'use client';

import Image from 'next/image';
import Link from 'next/link';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { apiRequest } from '../../lib/api';
import { localePath } from '../../lib/i18n';
import { useI18n } from '../../components/I18nProvider';
import AdminThemeToggle, { useAdminTheme } from './AdminThemeToggle';
import styles from './AdminDashboard.module.css';

type AdminModel = { name: string; app_label: string; model_name: string };
type AdminApp = { name: string; app_label: string; model_count: number; models: AdminModel[] };
type AdminDashboardData = {
  is_superuser: boolean;
  films_count: number | null;
  series_count: number | null;
  posts_count: number | null;
  apps: AdminApp[];
  team_management: boolean;
  recent_actions: {
    action: 'added' | 'changed' | 'deleted';
    object_repr: string;
    action_time: string;
    app_label: string | null;
    model_name: string | null;
    object_id: string | null;
  }[];
};
type CurrentUser = { username: string; email: string };

const words = {
  fr: {
    home: 'Accueil', news: 'Actualité', auth: 'Authentification et autorisation',
    groups: 'Comptes', social: 'Comptes sociaux', films: 'Films & Trailers',
    list: 'Maliste', series: 'Series', sites: 'Sites', trends: 'Tendances',
    users: 'Users', search: 'Rechercher une application ou un modèle',
    team: 'Gestion des équipes',
    recent: 'Actions récentes', site: 'Voir le site', logout: 'Déconnexion',
    manage: 'ESPACE DE GESTION', add: 'Ajouter', edit: 'Modifier',
    added: 'Ajout', changed: 'Modification', deleted: 'Suppression',
    noActions: 'Aucune activité récente.', noResults: 'Aucun modèle ne correspond à cette recherche.',
    loading: 'Chargement du tableau de bord…', error: 'Le tableau de bord ne peut pas être chargé.',
    signIn: 'Connectez-vous avec un compte administrateur pour continuer.',
  },
  en: {
    home: 'Home', news: 'News', auth: 'Authentication and authorization',
    groups: 'Accounts', social: 'Social accounts', films: 'Films & Trailers',
    list: 'My List', series: 'Series', sites: 'Sites', trends: 'Trends',
    users: 'Users', search: 'Search for an application or model',
    team: 'Team management',
    recent: 'Recent actions', site: 'View site', logout: 'Log out',
    manage: 'MANAGEMENT', add: 'Add', edit: 'Edit',
    added: 'Added', changed: 'Changed', deleted: 'Deleted',
    noActions: 'No recent activity.', noResults: 'No models match your search.',
    loading: 'Loading dashboard…', error: 'The dashboard could not be loaded.',
    signIn: 'Sign in with an administrator account to continue.',
  },
  sw: {
    home: 'Nyumbani', news: 'Habari', auth: 'Uthibitishaji na ruhusa',
    groups: 'Akaunti', social: 'Akaunti za kijamii', films: 'Filamu na trela',
    list: 'Orodha yangu', series: 'Mifululizo', sites: 'Tovuti', trends: 'Mwenendo',
    users: 'Watumiaji', search: 'Tafuta programu au modeli',
    team: 'Usimamizi wa kikundi',
    recent: 'Shughuli za hivi karibuni', site: 'Tazama tovuti', logout: 'Ondoka',
    manage: 'USIMAMIZI', add: 'Ongeza', edit: 'Hariri',
    added: 'Imeongezwa', changed: 'Imebadilishwa', deleted: 'Imefutwa',
    noActions: 'Hakuna shughuli za hivi karibuni.', noResults: 'Hakuna modeli inayolingana na utafutaji.',
    loading: 'Inapakia dashibodi…', error: 'Dashibodi haikuweza kupakiwa.',
    signIn: 'Ingia kwa akaunti ya msimamizi ili kuendelea.',
  },
  rn: {
    home: 'Ahabanza', news: 'Amakuru', auth: 'Kwinjira n’uburenganzira',
    groups: 'Konti', social: 'Konti zo ku mbuga', films: 'Amafilime na za trailer',
    list: 'Urutonde rwanje', series: 'Ibiganiro', sites: 'Imbuga', trends: 'Ibikundwa',
    users: 'Abakoresha', search: 'Rondera porogarama canke ikintu',
    team: 'Gucungera umugwi',
    recent: 'Ibikorwa vya vuba', site: 'Raba urubuga', logout: 'Sohoka',
    manage: 'UBUYOBOZI', add: 'Ongerako', edit: 'Hindura',
    added: 'Vyongereweko', changed: 'Vyahinduwe', deleted: 'Vyahanaguwe',
    noActions: 'Nta gikorwa giheruka.', noResults: 'Nta kintu gihuye n’ivyo urondera.',
    loading: 'Turiko turafungura…', error: 'Ntivyashobotse gufungura ubuyobozi.',
    signIn: 'Injira ukoresheje konti y’umuyobozi kugira ubandanirize.',
  },
} as const;

const appIcons: Record<string, string> = {
  actualite: '▤',
  auth: '◈',
  contenttypes: '▱',
  films: '▦',
  maliste: '▮',
  sites: '◎',
  socialaccount: '◉',
  series: '▣',
  tendances: '↗',
  users: '♟',
};

const sidebarOrder = [
  'actualite',
  'auth',
  'contenttypes',
  'socialaccount',
  'films',
  'maliste',
  'series',
  'sites',
  'tendances',
  'users',
];

export default function AdminHomePage() {
  const { locale } = useI18n();
  const { isDark, toggleTheme } = useAdminTheme();
  const t = words[locale];
  const [dashboard, setDashboard] = useState<AdminDashboardData | null>(null);
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [dashboardData, userData] = await Promise.all([
        apiRequest<AdminDashboardData>('admin/dashboard/'),
        apiRequest<CurrentUser>('auth/profile/'),
      ]);
      setDashboard(dashboardData);
      setUser(userData);
    } catch (requestError) {
      setDashboard(null);
      setError(requestError instanceof Error ? requestError.message : t.error);
    } finally {
      setLoading(false);
    }
  }, [t.error]);

  useEffect(() => {
    void load();
  }, [load]);

  const filteredApps = useMemo(() => {
    if (!dashboard) return [];
    const search = query.trim().toLocaleLowerCase(locale);
    if (!search) return dashboard.apps;
    return dashboard.apps
      .map((app) => ({
        ...app,
        models: app.models.filter((model) =>
          `${app.name} ${model.name}`.toLocaleLowerCase(locale).includes(search),
        ),
      }))
      .filter((app) => app.models.length > 0);
  }, [dashboard, locale, query]);

  const orderedApps = [...filteredApps].sort((a, b) => {
    const aIndex = sidebarOrder.indexOf(a.app_label.toLowerCase());
    const bIndex = sidebarOrder.indexOf(b.app_label.toLowerCase());
    return (aIndex < 0 ? sidebarOrder.length : aIndex) - (bIndex < 0 ? sidebarOrder.length : bIndex);
  });

  function modelLabel(app: AdminApp) {
    const labels: Record<string, string> = {
      actualite: t.news,
      auth: t.auth,
      films: t.films,
      maliste: t.list,
      series: t.series,
      sites: t.sites,
      tendances: t.trends,
      users: t.users,
      socialaccount: t.social,
    };
    return labels[app.app_label.toLowerCase()] || app.name;
  }

  return (
    <main className={styles.adminDashboard} data-admin-theme={isDark ? 'dark' : 'light'}>
      <aside className="admin-sidebar">
        <Link className="admin-brand" href={localePath('/', locale)}>
          <Image
            className="admin-brand-logo"
            src="/images/centlewood.png"
            alt=""
            width={48}
            height={48}
          />
          <span>CENTLEWOOD</span>
        </Link>
        <nav className="admin-sidebar-nav" aria-label="Administration">
          <Link className="admin-sidebar-link active" href={localePath('/admin', locale)}><span>⌂</span>{t.home}</Link>
          {orderedApps.map((app) => (
            <Link
              className="admin-sidebar-link"
              href={localePath(
                app.models[0]
                  ? `/admin/${app.models[0].app_label}/${app.models[0].model_name}/`
                  : '/admin',
                locale,
              )}
              key={app.app_label}
            >
              <span>{appIcons[app.app_label.toLowerCase()] || '◈'}</span>
              {modelLabel(app)}
            </Link>
          ))}
          {dashboard?.team_management && (
            <Link
              className="admin-sidebar-link"
              href={localePath('/admin/auth/group/add/', locale)}
            >
              <span>♟</span>{t.team}
            </Link>
          )}
          {dashboard?.is_superuser && (
            <>
              <Link className="admin-sidebar-link" href={localePath('/dashboard/admin/analytics', locale)}>
                <span>▥</span>{locale === 'fr' ? 'Analytiques' : 'Analytics'}
              </Link>
              <Link className="admin-sidebar-link" href={localePath('/dashboard/admin/logs', locale)}>
                <span>☷</span>{locale === 'fr' ? 'Journal d’activité' : 'Activity log'}
              </Link>
            </>
          )}
        </nav>
        <Link className="admin-sidebar-logout" href={localePath('/logout-confirm', locale)}>
          <span>⇥</span>{t.logout}
        </Link>
      </aside>

      <section className="admin-main">
        <header className="admin-topbar">
          <label className="admin-search">
            <span aria-hidden="true">⌕</span>
            <input
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder={t.search}
            />
            <kbd>↵</kbd>
          </label>
          <div className="admin-topbar-actions">
            <AdminThemeToggle isDark={isDark} onToggle={toggleTheme} />
            <span className="admin-user-avatar">{(user?.username || 'C').slice(0, 1).toUpperCase()}</span>
            <span className="admin-user-email" title={user?.email}>{user?.email || user?.username || 'CENTLEWOOD'}</span>
            <Link className="admin-square-action" href={localePath('/profile', locale)} aria-label="Profil">■</Link>
            <Link className="admin-topbar-link" href={localePath('/', locale)}>↗ <span>{t.site}</span></Link>
            <Link className="admin-topbar-link" href={localePath('/logout-confirm', locale)}>⇥ <span>{t.logout}</span></Link>
          </div>
        </header>

        <div className="admin-dashboard-content">
          {loading && <p className="admin-dashboard-status">{t.loading}</p>}
          {!loading && error && (
            <div className="admin-dashboard-error" role="alert">
              <strong>{t.error}</strong>
              <p>{error}</p>
              <p>{t.signIn}</p>
              <Link href={`${localePath('/login', locale)}?next=${encodeURIComponent(localePath('/admin', locale))}`}>
                {locale === 'fr' ? 'Ouvrir la connexion' : 'Sign in'}
              </Link>
              <button type="button" onClick={() => void load()}>{locale === 'fr' ? 'Réessayer' : 'Retry'}</button>
            </div>
          )}
          {!loading && dashboard && (
            <div className="admin-dashboard-grid">
              <section className="admin-app-grid" aria-label={t.manage}>
                {orderedApps.map((app) => (
                  <article className="admin-app-card" key={app.app_label}>
                    <header className="admin-app-card-heading">
                      <span className="admin-app-icon">{appIcons[app.app_label.toLowerCase()] || '◈'}</span>
                      <div>
                        <p>{t.manage}</p>
                        <h2>{modelLabel(app)}</h2>
                      </div>
                      <span className="admin-app-count">{app.models.length}</span>
                    </header>
                    <ul>
                      {app.models.map((model) => (
                        <li key={`${app.app_label}-${model.name}`}>
                          <Link
                            className="admin-model-name"
                            href={localePath(`/admin/${model.app_label}/${model.model_name}/`, locale)}
                          >
                            {model.name}
                          </Link>
                          <span className="admin-model-actions">
                            <Link
                              className="admin-add-link"
                              href={localePath(`/admin/${model.app_label}/${model.model_name}/add/`, locale)}
                              aria-label={`${t.add} : ${model.name}`}
                              title={t.add}
                            >
                              +
                            </Link>
                            <Link
                              className="admin-edit-link"
                              href={localePath(`/admin/${model.app_label}/${model.model_name}/`, locale)}
                              aria-label={`${t.edit} : ${model.name}`}
                              title={t.edit}
                            >
                              ✎
                            </Link>
                          </span>
                        </li>
                      ))}
                    </ul>
                  </article>
                ))}
                {orderedApps.length === 0 && <p className="admin-no-results">{t.noResults}</p>}
              </section>

              <aside className="admin-recent-card">
                <h2><span aria-hidden="true">ϟ</span>{t.recent}</h2>
                {dashboard.recent_actions.length > 0 ? (
                  <ol>
                    {dashboard.recent_actions.map((action, index) => (
                      <li key={`${action.action_time}-${index}`}>
                        <span className="admin-recent-icon">＋</span>
                        <div>
                          <p>{t[action.action]} : {action.app_label && action.model_name
                            ? <Link href={localePath(
                              `/admin/${action.app_label}/${action.model_name}/${action.object_id && action.action !== 'deleted' ? `${action.object_id}/change/` : ''}`,
                              locale,
                            )}>{action.object_repr}</Link>
                            : <strong>{action.object_repr}</strong>}</p>
                          <time dateTime={action.action_time}>
                            {new Intl.DateTimeFormat(locale, { dateStyle: 'short', timeStyle: 'short' }).format(new Date(action.action_time))}
                          </time>
                        </div>
                      </li>
                    ))}
                  </ol>
                ) : <p className="admin-no-actions">{t.noActions}</p>}
              </aside>
            </div>
          )}
        </div>
      </section>
    </main>
  );
}
