'use client';

import Link from 'next/link';
import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { useRouter } from 'next/navigation';
import { apiRequest } from '../../lib/api';
import { localePath } from '../../lib/i18n';
import { useI18n } from '../../components/I18nProvider';
import AdminThemeToggle, { useAdminTheme } from '../admin/AdminThemeToggle';
import styles from '../admin/AdminDashboard.module.css';

type Panel = 'overview' | 'analytics' | 'logs' | 'users' | 'user-edit' | 'trends';
type DashboardData = {
  films_count: number | null;
  series_count: number | null;
  posts_count: number | null;
};
type UserRecord = {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  is_active: boolean;
};
type Page<T> = { count: number; next: string | null; previous: string | null; results: T[] };
type AnalyticsData = {
  period_label: string;
  total_views: number;
  watch_hours: number;
  active_viewers: number;
  active_subscribers: number;
  retention_rate: number | null;
  peak_hour: string;
  top_week: { content_title: string; type_label: string; views: number; watched_seconds: number }[];
  chart_data: {
    labels: string[];
    datasets: { label: string; data: number[]; borderColor: string }[];
    watchDatasets: { label: string; data: number[]; borderColor: string }[];
    hourLabels: string[];
    hourData: number[];
    genderLabels: string[];
    genderData: number[];
    countryLabels: string[];
    countryData: number[];
  };
  catalog: Record<string, number>;
  content_details: { id: number; type: string; title: string; status: string; views: number; watch_seconds: number; completions: number; interactions: number; created_at: string | null }[];
  content_activity: { labels: string[]; created_data: number[] };
  subscriptions: {
    total: number; legacy_total: number; legacy_active: number; created_in_period: number; active: number; expired: number; canceled: number;
    payments_successful: number; payments_failed: number; payments_pending: number;
    simulated_amount: string; simulated_amount_period: string;
    by_plan: { label: string; plan: string; total: number }[];
    by_provider: { provider: string; successful: number; simulated_amount: string }[];
    labels: string[]; created_data: number[]; paid_data: number[];
    recent_payments: { id: number; user__username: string; user__email: string; provider: string; plan_type: string; status: string; amount: string; currency: string; created_at: string; paid_at: string | null; provider_transaction_id: string }[];
    recent_subscriptions: { id: number; user__username: string; plan_type: string; status: string; max_screens: number; max_profiles: number; start_date: string; end_date: string; created_at: string }[];
  };
};
type ActivityData = {
  page: number;
  pages: number;
  count: number;
  rows: {
    created_at: string;
    category: string;
    action: string;
    actor: { username: string; email: string } | null;
    target: string;
    detail: string;
    ip_address: string | null;
  }[];
};
type TrendStats = {
  trends_count: number;
  total_views: number;
  total_likes: number;
  active_viewers: number;
};

const text = {
  fr: {
    title: 'Espace administration', overview: 'Vue d’ensemble', analytics: 'Analytiques',
    logs: 'Journal d’activité', users: 'Utilisateurs', trends: 'Tendances',
    home: 'Accueil', site: 'Voir le site', djangoAdmin: 'Admin Django', logout: 'Déconnexion',
    loading: 'Chargement…', error: 'Impossible de charger les données.',
    films: 'Films', series: 'Séries', news: 'Actualités', go: 'Ouvrir',
    period: 'Période', week: '7 derniers jours', month: '30 derniers jours', year: '12 derniers mois',
    views: 'Vues', hours: 'Heures regardées', viewers: 'Spectateurs actifs',
    subscribers: 'Abonnés actifs', retention: 'Fidélisation', peak: 'Heure de pointe',
    top: 'Contenus les plus vus cette semaine', content: 'Contenu', type: 'Type',
    count: 'Nombre', search: 'Rechercher', category: 'Catégorie', all: 'Tout',
    security: 'Sécurité', admin: 'Administration', playback: 'Lecture', date: 'Date',
    action: 'Action', actor: 'Utilisateur', target: 'Cible', detail: 'Détail',
    previous: 'Précédent', next: 'Suivant', active: 'Actif', inactive: 'Inactif',
    email: 'E-mail', username: 'Nom d’utilisateur', save: 'Enregistrer',
    firstName: 'Prénom', lastName: 'Nom',
    saved: 'Modifications enregistrées.', notFound: 'Utilisateur introuvable.',
    trendCount: 'Tendances publiées', likes: 'J’aime', back: 'Retour à l’administration',
    unauthorized: 'Accès réservé à un compte administrateur.',
  },
  en: {
    title: 'Administration', overview: 'Overview', analytics: 'Analytics',
    logs: 'Activity log', users: 'Users', trends: 'Trends',
    home: 'Home', site: 'View site', djangoAdmin: 'Django admin', logout: 'Log out',
    loading: 'Loading…', error: 'Unable to load data.',
    films: 'Films', series: 'Series', news: 'News', go: 'Open',
    period: 'Period', week: 'Last 7 days', month: 'Last 30 days', year: 'Last 12 months',
    views: 'Views', hours: 'Watch hours', viewers: 'Active viewers',
    subscribers: 'Active subscribers', retention: 'Retention', peak: 'Peak hour',
    top: 'Most watched this week', content: 'Content', type: 'Type',
    count: 'Count', search: 'Search', category: 'Category', all: 'All',
    security: 'Security', admin: 'Administration', playback: 'Playback', date: 'Date',
    action: 'Action', actor: 'User', target: 'Target', detail: 'Details',
    previous: 'Previous', next: 'Next', active: 'Active', inactive: 'Inactive',
    email: 'Email', username: 'Username', save: 'Save',
    firstName: 'First name', lastName: 'Last name',
    saved: 'Changes saved.', notFound: 'User not found.',
    trendCount: 'Published trends', likes: 'Likes', back: 'Back to administration',
    unauthorized: 'Administrator access is required.',
  },
  sw: {
    title: 'Usimamizi', overview: 'Muhtasari', analytics: 'Takwimu',
    logs: 'Kumbukumbu za shughuli', users: 'Watumiaji', trends: 'Mwenendo',
    home: 'Nyumbani', site: 'Tazama tovuti', djangoAdmin: 'Django admin', logout: 'Ondoka',
    loading: 'Inapakia…', error: 'Imeshindikana kupakia data.',
    films: 'Filamu', series: 'Mifululizo', news: 'Habari', go: 'Fungua',
    period: 'Kipindi', week: 'Siku 7 zilizopita', month: 'Siku 30 zilizopita', year: 'Miezi 12 iliyopita',
    views: 'Mionekano', hours: 'Saa za kutazama', viewers: 'Watazamaji hai',
    subscribers: 'Wanachama hai', retention: 'Uhifadhi', peak: 'Saa yenye kilele',
    top: 'Maudhui yaliyotazamwa zaidi wiki hii', content: 'Maudhui', type: 'Aina',
    count: 'Idadi', search: 'Tafuta', category: 'Kategoria', all: 'Zote',
    security: 'Usalama', admin: 'Usimamizi', playback: 'Uchezaji', date: 'Tarehe',
    action: 'Kitendo', actor: 'Mtumiaji', target: 'Lengo', detail: 'Maelezo',
    previous: 'Iliyotangulia', next: 'Ifuatayo', active: 'Hai', inactive: 'Haifanyi kazi',
    email: 'Barua pepe', username: 'Jina la mtumiaji', save: 'Hifadhi',
    firstName: 'Jina la kwanza', lastName: 'Jina la ukoo',
    saved: 'Mabadiliko yamehifadhiwa.', notFound: 'Mtumiaji hapatikani.',
    trendCount: 'Mwenendo uliochapishwa', likes: 'Vipendwa', back: 'Rudi kwenye usimamizi',
    unauthorized: 'Ufikiaji wa msimamizi unahitajika.',
  },
  rn: {
    title: 'Ubuyobozi', overview: 'Incamake', analytics: 'Ivyegeranyo',
    logs: 'Ibikorwa', users: 'Abakoresha', trends: 'Ibikundwa',
    home: 'Ahabanza', site: 'Raba urubuga', djangoAdmin: 'Admin Django', logout: 'Sohoka',
    loading: 'Biriko birafunguka…', error: 'Ntibishobotse gufungura amakuru.',
    films: 'Amafilime', series: 'Ibiganiro', news: 'Amakuru', go: 'Fungura',
    period: 'Ikiringo', week: 'Imisi 7 iheze', month: 'Imisi 30 iheze', year: 'Amezi 12 iheze',
    views: 'Ivyarabwe', hours: 'Amasaha yo kuraba', viewers: 'Abaraba ubu',
    subscribers: 'Abanywanyi bakora', retention: 'Abagumyeho', peak: 'Isaha irabwa cane',
    top: 'Ibikundwa kuruta muri iyi ndwi', content: 'Ibirimwo', type: 'Ubwoko',
    count: 'Igitigiri', search: 'Rondera', category: 'Iciswe', all: 'Vyose',
    security: 'Umutekano', admin: 'Ubuyobozi', playback: 'Kuraba', date: 'Itariki',
    action: 'Igikorwa', actor: 'Umukoresha', target: 'Ico yerekeye', detail: 'Ibisobanuro',
    previous: 'Inyuma', next: 'Imbere', active: 'Birakora', inactive: 'Ntibikora',
    email: 'Imeyili', username: 'Izina', save: 'Bika',
    firstName: 'Izina ry’imbere', lastName: 'Izina ry’umuryango',
    saved: 'Ivyo wahinduye vyarabitswe.', notFound: 'Uwo mukoresha ntaboneka.',
    trendCount: 'Ibikundwa vyasohowe', likes: 'Ivyakunzwe', back: 'Subira ku buyobozi',
    unauthorized: 'Utegerezwa kuba umuyobozi kugira winjire.',
  },
} as const;

function message(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

function AnalyticsLineChart({ title, labels, datasets }: { title: string; labels: string[]; datasets: { label: string; data: number[]; color: string }[] }) {
  const width = 760, height = 250, left = 46, right = 18, top = 18, bottom = 38;
  const values = datasets.flatMap((dataset) => dataset.data);
  const max = Math.max(1, ...values);
  const x = (index: number, length: number) => left + (length <= 1 ? 0 : index * (width - left - right) / (length - 1));
  const y = (value: number) => top + (height - top - bottom) * (1 - value / max);
  const ticks = [0, .25, .5, .75, 1];
  return <section className="admin-chart analytics-line-chart">
    <h3>{title}</h3>
    {!labels.length ? <p>Aucune donnée pour cette période.</p> : <>
      <div className="analytics-legend">{datasets.map((dataset) => <span key={dataset.label}><i style={{ background: dataset.color }} />{dataset.label}</span>)}</div>
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={title}>
        {ticks.map((tick) => <g key={tick}><line x1={left} x2={width - right} y1={y(max * tick)} y2={y(max * tick)} stroke="currentColor" opacity=".12" /><text x={left - 8} y={y(max * tick) + 4} textAnchor="end">{Math.round(max * tick)}</text></g>)}
        {datasets.map((dataset) => {
          const points = dataset.data.map((value, index) => `${x(index, labels.length)},${y(value)}`).join(' ');
          return <g key={dataset.label}><polyline points={points} fill="none" stroke={dataset.color} strokeWidth="3" strokeLinejoin="round" strokeLinecap="round" />
            {dataset.data.map((value, index) => <circle key={`${index}-${value}`} cx={x(index, labels.length)} cy={y(value)} r="4" fill={dataset.color}><title>{`${labels[index]} · ${dataset.label}: ${value}`}</title></circle>)}</g>;
        })}
        {[0, Math.floor((labels.length - 1) / 2), labels.length - 1].filter((value, index, all) => all.indexOf(value) === index).map((index) => <text key={index} x={x(index, labels.length)} y={height - 8} textAnchor={index === 0 ? 'start' : index === labels.length - 1 ? 'end' : 'middle'}>{labels[index]}</text>)}
      </svg>
    </>}
  </section>;
}

function AnalyticsBars({ title, rows }: { title: string; rows: { label: string; value: number; color: string }[] }) {
  const max = Math.max(1, ...rows.map((row) => row.value));
  return <section className="admin-chart analytics-bars"><h3>{title}</h3>{rows.length ? rows.map((row) => <div className="analytics-bar" key={row.label}>
    <span>{row.label}</span><i><b style={{ width: `${row.value * 100 / max}%`, background: row.color }} /></i><strong>{row.value}</strong>
  </div>) : <p>Aucune donnée.</p>}</section>;
}

export default function AdminPanel({ panel, userId }: { panel: Panel; userId?: string }) {
  const { locale } = useI18n();
  const router = useRouter();
  const { isDark, toggleTheme } = useAdminTheme();
  const words = text[locale];
  const [data, setData] = useState<DashboardData | AnalyticsData | ActivityData | TrendStats | Page<UserRecord> | UserRecord | null>(null);
  const [isSuperuser, setIsSuperuser] = useState<boolean | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [period, setPeriod] = useState('week');
  const [query, setQuery] = useState('');
  const [searchInput, setSearchInput] = useState('');
  const [category, setCategory] = useState('all');
  const [page, setPage] = useState(1);
  const [saved, setSaved] = useState(false);
  const [contentFilter, setContentFilter] = useState('all');
  const [contentSearch, setContentSearch] = useState('');

  useEffect(() => {
    let active = true;
    apiRequest<{ is_superuser: boolean; account_type: 'owner' | 'member' }>('auth/profile/').then((profile) => {
      if (!active) return;
      const canViewAdminTools = profile.is_superuser && profile.account_type !== 'member';
      setIsSuperuser(canViewAdminTools);
      if (!canViewAdminTools && ['analytics', 'logs', 'users', 'user-edit'].includes(panel)) {
        router.replace(localePath('/dashboard/admin', locale));
      }
    }).catch((profileError: unknown) => {
      if (!active) return;
      setIsSuperuser(false);
      setError(message(profileError, words.error));
      if (['analytics', 'logs', 'users', 'user-edit'].includes(panel)) {
        router.replace(localePath('/dashboard/admin', locale));
      }
    });
    return () => {
      active = false;
    };
  }, [locale, panel, router, words.error]);

  const loadData = useCallback(async () => {
    setError('');
    try {
      if (panel === 'overview') setData(await apiRequest<DashboardData>('admin/dashboard/'));
      else if (panel === 'analytics') {
        setData(await apiRequest<AnalyticsData>(`analytics/dashboard/?period=${period}`));
      } else if (panel === 'logs') {
        const params = new URLSearchParams({ page: String(page), type: category });
        if (query.trim()) params.set('q', query.trim());
        setData(await apiRequest<ActivityData>(`analytics/logs/?${params}`));
      } else if (panel === 'users') {
        const params = new URLSearchParams({ page: String(page) });
        if (query.trim()) params.set('q', query.trim());
        setData(await apiRequest<Page<UserRecord>>(`admin/users/?${params}`));
      } else if (panel === 'user-edit' && userId) {
        setData(await apiRequest<UserRecord>(`admin/users/${encodeURIComponent(userId)}/`));
      } else if (panel === 'trends') setData(await apiRequest<TrendStats>('admin/trends/'));
    } catch (loadError) {
      setError(message(loadError, words.error));
      setData(null);
    }
  }, [category, page, panel, period, query, userId, words.error]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  async function submitUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (panel !== 'user-edit' || !userId || !data || !('id' in data)) return;
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setSaved(false);
    setError('');
    try {
      const updated = await apiRequest<UserRecord>(`admin/users/${encodeURIComponent(userId)}/`, {
        method: 'PATCH',
        body: JSON.stringify({
          email: String(form.get('email') || ''),
          first_name: String(form.get('first_name') || ''),
          last_name: String(form.get('last_name') || ''),
          is_active: form.get('is_active') === 'on',
        }),
      });
      setData(updated);
      setSaved(true);
    } catch (saveError) {
      setError(message(saveError, words.error));
    } finally {
      setBusy(false);
    }
  }

  const title = panel === 'overview' ? words.overview
    : panel === 'analytics' ? words.analytics
      : panel === 'logs' ? words.logs
        : panel === 'users' || panel === 'user-edit' ? words.users
          : panel === 'trends' ? words.trends : words.title;

  if (['analytics', 'logs', 'users', 'user-edit'].includes(panel) && isSuperuser !== true) {
    return (
      <main className={styles.adminDashboard} data-admin-theme={isDark ? 'dark' : 'light'}>
        <p className="admin-dashboard-status" role="status">
          {isSuperuser === null ? words.loading : words.unauthorized}
        </p>
      </main>
    );
  }

  return (
    <main className={styles.adminDashboard} data-admin-theme={isDark ? 'dark' : 'light'}>
      <aside className="admin-sidebar">
        <Link className="admin-brand" href={localePath('/', locale)}>
          <span className="admin-brand-play" aria-hidden="true">▶</span>
          <span>CENTLEWOOD</span>
        </Link>
        <nav className="admin-sidebar-nav" aria-label={words.title}>
          <Link className={`admin-sidebar-link${panel === 'overview' ? ' active' : ''}`} href={localePath('/dashboard/admin', locale)}>
            <span aria-hidden="true">⌂</span>{words.home}
          </Link>
          {isSuperuser && (
            <>
              <Link className={`admin-sidebar-link${panel === 'analytics' ? ' active' : ''}`} href={localePath('/dashboard/admin/analytics', locale)}>
                <span aria-hidden="true">▥</span>{words.analytics}
              </Link>
              <Link className={`admin-sidebar-link${panel === 'logs' ? ' active' : ''}`} href={localePath('/dashboard/admin/logs', locale)}>
                <span aria-hidden="true">☷</span>{words.logs}
              </Link>
              <Link className={`admin-sidebar-link${panel === 'users' || panel === 'user-edit' ? ' active' : ''}`} href={localePath('/dashboard/admin/users', locale)}>
                <span aria-hidden="true">♟</span>{words.users}
              </Link>
            </>
          )}
        </nav>
        <Link className="admin-sidebar-logout" href={localePath('/logout-confirm', locale)}>
          <span aria-hidden="true">⇥</span>{words.logout}
        </Link>
      </aside>
      <section className="admin-main">
        <header className="admin-topbar">
          {(panel === 'users' || panel === 'logs') ? (
            <form className="admin-search" role="search" onSubmit={(event) => {
              event.preventDefault();
              setPage(1);
              setQuery(searchInput);
            }}>
              <label className="visually-hidden" htmlFor="admin-panel-search">{words.search}</label>
              <span aria-hidden="true">⌕</span>
              <input id="admin-panel-search" type="search" value={searchInput} onChange={(event) => setSearchInput(event.target.value)} placeholder={words.search} />
              <kbd aria-hidden="true">↵</kbd>
            </form>
          ) : (
            <div className="admin-panel-context"><span>{words.title}</span></div>
          )}
          <div className="admin-topbar-actions">
            <AdminThemeToggle isDark={isDark} onToggle={toggleTheme} />
            <span className="admin-user-avatar" aria-hidden="true">C</span>
            <Link className="admin-topbar-link" href={localePath('/', locale)}>↗ <span>{words.site}</span></Link>
            <Link className="admin-topbar-link" href="/admin/">▣ <span>{words.djangoAdmin}</span></Link>
          </div>
        </header>
        <div className="admin-dashboard-content">
          <section className="admin-panel-content">
            <div className="admin-panel-heading">
              <div>
                <p className="admin-panel-eyebrow">{words.title}</p>
                <h1>{title}</h1>
              </div>
              {panel !== 'overview' && (
                <Link className="admin-panel-back" href={localePath('/dashboard/admin', locale)}>← {words.back}</Link>
              )}
            </div>
        {panel === 'analytics' && (
          <label className="admin-filter">
            {words.period}
            <select value={period} onChange={(event) => setPeriod(event.target.value)}>
              <option value="week">{words.week}</option>
              <option value="month">{words.month}</option>
              <option value="year">{words.year}</option>
            </select>
          </label>
        )}
        {panel === 'logs' && (
          <div className="admin-toolbar">
            <label>{words.category}
              <select value={category} onChange={(event) => { setCategory(event.target.value); setPage(1); }}>
                <option value="all">{words.all}</option>
                <option value="security">{words.security}</option>
                <option value="admin">{words.admin}</option>
                <option value="playback">{words.playback}</option>
              </select>
            </label>
          </div>
        )}
        {error && <p className="admin-error" role="alert">{error}</p>}
        {!data && !error && <p className="status">{words.loading}</p>}
        {panel === 'overview' && data && 'films_count' in data && (
          <div className="admin-card-grid">
            {[
              [words.films, data.films_count],
              [words.series, data.series_count],
              [words.news, data.posts_count],
            ].map(([label, count]) => <div className="admin-stat" key={label}><span>{label}</span><strong>{count}</strong></div>)}
            {isSuperuser && (
              <>
                <Link className="admin-card" href={localePath('/dashboard/admin/analytics', locale)}>{words.analytics} →</Link>
                <Link className="admin-card" href={localePath('/dashboard/admin/logs', locale)}>{words.logs} →</Link>
                <Link className="admin-card" href={localePath('/dashboard/admin/users', locale)}>{words.users} →</Link>
              </>
            )}
            <Link className="admin-card" href={localePath('/dashboard/trends', locale)}>{words.trends} →</Link>
            <Link className="admin-card" href="/admin/">{words.go} Django admin →</Link>
          </div>
        )}
        {panel === 'analytics' && data && 'chart_data' in data && (
          <>
            <div className="admin-stat-grid">
              {[
                [words.views, data.total_views],
                [words.hours, data.watch_hours],
                [words.viewers, data.active_viewers],
                [words.subscribers, data.active_subscribers],
                [words.retention, data.retention_rate == null ? '—' : `${data.retention_rate}%`],
                [words.peak, data.peak_hour],
              ].map(([label, value]) => <div className="admin-stat" key={label}><span>{label}</span><strong>{value}</strong></div>)}
            </div>
            <h2>Catalogue complet du site</h2>
            <div className="admin-stat-grid analytics-catalog-grid">
              {[
                ['Films', data.catalog.films], ['Parties de films', data.catalog.film_parts], ['Bandes-annonces', data.catalog.trailers],
                ['Séries', data.catalog.series], ['Épisodes', data.catalog.series_episodes], ['Épisodes vidéo', data.catalog.film_episodes],
                ['Tendances', data.catalog.trends], ['Épisodes tendance', data.catalog.trend_episodes], ['Actualités', data.catalog.news_posts],
              ].map(([label, value]) => <div className="admin-stat" key={label}><span>{label}</span><strong>{value}</strong></div>)}
            </div>
            <div className="admin-chart-grid analytics-chart-grid">
              <AnalyticsLineChart title="Vues des médias par période" labels={data.chart_data.labels} datasets={data.chart_data.datasets.map((dataset) => ({ label: dataset.label, data: dataset.data, color: dataset.borderColor }))} />
              <AnalyticsLineChart title="Heures regardées par période" labels={data.chart_data.labels} datasets={data.chart_data.watchDatasets.map((dataset) => ({ label: dataset.label, data: dataset.data, color: dataset.borderColor }))} />
              <AnalyticsLineChart title="Abonnements et paiements réussis" labels={data.subscriptions.labels} datasets={[
                { label: 'Nouveaux abonnements', data: data.subscriptions.created_data, color: '#e0b900' },
                { label: 'Paiements test réussis', data: data.subscriptions.paid_data, color: '#32a879' },
              ]} />
              <AnalyticsLineChart title="Contenus ajoutés au catalogue" labels={data.content_activity.labels} datasets={[
                { label: 'Nouveaux contenus', data: data.content_activity.created_data, color: '#8b6cf6' },
              ]} />
              <AnalyticsBars title="Abonnements par formule · offres actuelles" rows={data.subscriptions.by_plan.map((row, index) => ({ label: row.label, value: row.total, color: ['#e0b900', '#36a2eb', '#32a879', '#8b6cf6'][index % 4] }))} />
              <AnalyticsBars title="Paiements test réussis par fournisseur" rows={data.subscriptions.by_provider.map((row, index) => ({ label: `${row.provider} · ${row.simulated_amount}`, value: row.successful, color: ['#e0b900', '#36a2eb', '#32a879', '#8b6cf6'][index % 4] }))} />
            </div>
            <h2>Détail de chaque contenu · {data.period_label}</h2>
            <div className="admin-toolbar analytics-detail-tools">
              <label>Type de contenu<select value={contentFilter} onChange={(event) => setContentFilter(event.target.value)}><option value="all">Tous</option>{Array.from(new Set(data.content_details.map((item) => item.type))).sort().map((type) => <option key={type}>{type}</option>)}</select></label>
              <label>Rechercher<input type="search" value={contentSearch} onChange={(event) => setContentSearch(event.target.value)} placeholder="Titre du contenu" /></label>
              <span>{data.content_details.filter((item) => (contentFilter === 'all' || item.type === contentFilter) && item.title.toLowerCase().includes(contentSearch.toLowerCase())).length} contenu(s)</span>
            </div>
            <div className="admin-table-wrap"><table className="admin-table analytics-detail-table"><thead><tr><th>Type</th><th>Contenu</th><th>État</th><th>Vues</th><th>Heures visionnées</th><th>Fin de lecture</th><th>Engagements</th></tr></thead>
              <tbody>{data.content_details.filter((item) => (contentFilter === 'all' || item.type === contentFilter) && item.title.toLowerCase().includes(contentSearch.toLowerCase())).map((item) => <tr key={`${item.type}-${item.id}`}><td>{item.type}</td><td>{item.title}</td><td>{item.status}</td><td>{item.views}</td><td>{(item.watch_seconds / 3600).toFixed(1)}</td><td>{item.completions}</td><td>{item.interactions}</td></tr>)}</tbody>
            </table></div>
            <h2>Abonnements activés · {data.period_label}</h2>
            <p className="analytics-test-note">Les montants et transactions affichés sont des simulations de test, pas des revenus réellement encaissés.</p>
            <div className="admin-stat-grid">
              {[
                ['Abonnements créés sur la période', data.subscriptions.created_in_period], ['Abonnements actuellement actifs', data.subscriptions.active + data.subscriptions.legacy_active],
                ['Expirés', data.subscriptions.expired], ['Annulés', data.subscriptions.canceled], ['Paiements test réussis', data.subscriptions.payments_successful],
                ['Échecs de paiement', data.subscriptions.payments_failed], ['Paiements en attente', data.subscriptions.payments_pending],
                ['Montant simulé sur la période', `${data.subscriptions.simulated_amount_period} USD`], ['Montant simulé cumulé', `${data.subscriptions.simulated_amount} USD`],
              ].map(([label, value]) => <div className="admin-stat" key={label}><span>{label}</span><strong>{value}</strong></div>)}
            </div>
            <h2>Transactions de la période · paiements simulés</h2>
            <div className="admin-table-wrap"><table className="admin-table"><thead><tr><th>Date</th><th>Compte</th><th>Formule</th><th>Fournisseur</th><th>État</th><th>Montant simulé</th><th>Référence</th></tr></thead>
              <tbody>{data.subscriptions.recent_payments.map((payment) => <tr key={payment.id}><td>{new Date(payment.created_at).toLocaleString(locale)}</td><td>{payment.user__username}<br />{payment.user__email}</td><td>{payment.plan_type}</td><td>{payment.provider}</td><td>{payment.status}</td><td>{payment.amount} {payment.currency}</td><td>{payment.provider_transaction_id || '—'}</td></tr>)}</tbody>
            </table></div>
            <h2>Historique des abonnements activés</h2>
            <div className="admin-table-wrap"><table className="admin-table"><thead><tr><th>Date de création</th><th>Compte</th><th>Formule</th><th>État</th><th>Écrans</th><th>Profils</th><th>Expiration</th></tr></thead>
              <tbody>{data.subscriptions.recent_subscriptions.map((subscription) => <tr key={subscription.id}><td>{new Date(subscription.created_at).toLocaleString(locale)}</td><td>{subscription.user__username}</td><td>{subscription.plan_type}</td><td>{subscription.status}</td><td>{subscription.max_screens}</td><td>{subscription.max_profiles}</td><td>{new Date(subscription.end_date).toLocaleDateString(locale)}</td></tr>)}</tbody>
            </table></div>
          </>
        )}
        {panel === 'trends' && data && 'trends_count' in data && (
          <div className="admin-stat-grid">
            {[
              [words.trendCount, data.trends_count], [words.views, data.total_views],
              [words.likes, data.total_likes], [words.viewers, data.active_viewers],
            ].map(([label, value]) => <div className="admin-stat" key={label}><span>{label}</span><strong>{value}</strong></div>)}
          </div>
        )}
        {panel === 'users' && data && 'results' in data && (
          <>
            <div className="admin-table-wrap"><table className="admin-table"><thead><tr><th>{words.username}</th><th>{words.email}</th><th>{words.active}</th><th /></tr></thead>
              <tbody>{data.results.map((user) => <tr key={user.id}><td>{user.username}</td><td>{user.email}</td><td>{user.is_active ? words.active : words.inactive}</td><td><Link href={localePath(`/dashboard/admin/users/${user.id}/edit`, locale)}>{words.go}</Link></td></tr>)}</tbody>
            </table></div>
            <div className="admin-pagination"><button className="filter-chip" disabled={!data.previous} onClick={() => setPage((value) => Math.max(1, value - 1))}>{words.previous}</button><span>{data.count}</span><button className="filter-chip" disabled={!data.next} onClick={() => setPage((value) => value + 1)}>{words.next}</button></div>
          </>
        )}
        {panel === 'logs' && data && 'rows' in data && (
          <>
            <div className="admin-table-wrap"><table className="admin-table"><thead><tr><th>{words.date}</th><th>{words.category}</th><th>{words.action}</th><th>{words.actor}</th><th>{words.target}</th><th>{words.detail}</th></tr></thead>
              <tbody>{data.rows.map((row, index) => <tr key={`${row.created_at}-${index}`}><td>{new Date(row.created_at).toLocaleString(locale)}</td><td>{row.category}</td><td>{row.action}</td><td>{row.actor?.username || '—'}</td><td>{row.target}</td><td>{row.detail}</td></tr>)}</tbody>
            </table></div>
            <div className="admin-pagination"><button className="filter-chip" disabled={data.page <= 1} onClick={() => setPage((value) => Math.max(1, value - 1))}>{words.previous}</button><span>{data.page} / {data.pages}</span><button className="filter-chip" disabled={data.page >= data.pages} onClick={() => setPage((value) => value + 1)}>{words.next}</button></div>
          </>
        )}
        {panel === 'user-edit' && data && 'id' in data && (
          <form className="admin-user-form" onSubmit={submitUser}>
            <label>{words.username}<input value={data.username} disabled /></label>
            <label>{words.email}<input name="email" type="email" defaultValue={data.email} required /></label>
            <label>{words.firstName}<input name="first_name" defaultValue={data.first_name} /></label>
            <label>{words.lastName}<input name="last_name" defaultValue={data.last_name} /></label>
            <label className="admin-checkbox"><input name="is_active" type="checkbox" defaultChecked={data.is_active} />{words.active}</label>
            <button className="filter-chip" disabled={busy}>{busy ? words.loading : words.save}</button>
            {saved && <p role="status">{words.saved}</p>}
          </form>
        )}
          </section>
        </div>
      </section>
    </main>
  );
}
