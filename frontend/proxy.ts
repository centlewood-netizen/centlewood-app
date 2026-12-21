import { NextResponse, type NextRequest } from 'next/server';

const supportedLocales = ['fr', 'en', 'sw', 'rn'] as const;
type SupportedLocale = (typeof supportedLocales)[number];

function isSupportedLocale(value: string | undefined): value is SupportedLocale {
  return supportedLocales.some((locale) => locale === value);
}

function preferredLocale(request: NextRequest): SupportedLocale {
  const cookieLocale = request.cookies.get('NEXT_LOCALE')?.value;
  if (isSupportedLocale(cookieLocale)) return cookieLocale;

  const languages = request.headers.get('accept-language') || '';
  for (const language of languages.split(',')) {
    const locale = language.split(';')[0].trim().split('-')[0];
    if (isSupportedLocale(locale)) return locale;
  }
  return 'fr';
}

function legacyLocalizedPath(pathname: string): string | null {
  const match = pathname.match(/^\/(fr|en|sw|rn)(?=\/|$)(.*)$/);
  if (!match) return null;
  const [, locale, localizedPath] = match;
  const path = localizedPath.replace(/\/+$/, '') || '/';

  if (path.startsWith('/accounts/google/')) return path;
  if (path === '/accounts') return `/${locale}/login/`;
  if (path === '/admin/analytics' || path === '/admin/analytics/logs') {
    return `/${locale}/dashboard/admin/analytics${path.endsWith('/logs') ? '/logs' : ''}/`;
  }
  const pageAliases: Record<string, string> = {
    '/about': '/pages/about',
    '/contact': '/pages/contact',
    '/audio-subtitles': '/pages/audio-subtitles',
    '/entreprise': '/pages/about',
    '/presse': '/pages/presse',
    '/aide': '/pages/help',
    '/help': '/pages/help',
    '/confidentialite': '/pages/confidentialite',
    '/cartes-cadeaux': '/pages/cartes-cadeaux',
    '/gift-cards': '/pages/gift-cards',
    '/conditions': '/pages/conditions',
    '/terms': '/pages/terms',
  };
  if (pageAliases[path]) return `/${locale}${pageAliases[path]}/`;
  if (path === '/accounts/login') return `/${locale}/login/`;
  if (path === '/accounts/signup') return `/${locale}/register/`;
  if (path === '/accounts/logout') return `/${locale}/logout-confirm/`;
  if (path === '/accounts/password/change') return `/${locale}/profile/password/`;
  if (path.startsWith('/accounts/password/')) return `/${locale}/login/`;
  if (path.startsWith('/accounts/email/')) return `/${locale}/profile/edit/`;
  if (path.startsWith('/accounts/')) return `/${locale}/login/`;
  if (path === '/films/films') return `/${locale}/films/`;
  if (path === '/actualite/home') return `/${locale}/actualite/`;
  if (path === '/dashboard/apps') return `/${locale}/dashboard/admin/`;
  if (path === '/users/login') return `/${locale}/login/`;
  if (path === '/users/register' || path === '/users/signup') return `/${locale}/register/`;
  if (path === '/users/logout') return `/${locale}/logout-confirm/`;
  if (path === '/users/profile') return `/${locale}/profile/`;
  if (path === '/users/profile/edit') return `/${locale}/profile/edit/`;
  if (path === '/users/password/change') return `/${locale}/profile/password/`;
  if (path === '/users/dashboard') return `/${locale}/dashboard/`;
  if (path === '/users/list' || path === '/users/admin/users') {
    return `/${locale}/dashboard/admin/users/`;
  }
  if (/^\/users\/admin\/users\/\d+\/edit$/.test(path)) {
    return `/${locale}/dashboard/admin/users/${path.split('/')[4]}/edit/`;
  }
  if (path === '/users/admin/dashboard' || path === '/dashboard/admin') {
    return `/${locale}/admin/`;
  }
  const userDetail = path.match(/^\/users\/(\d+)$/);
  if (userDetail) return `/${locale}/dashboard/admin/users/${userDetail[1]}/edit/`;
  if (path === '/Maliste/my-list') return `/${locale}/my-list/`;
  if (path === '/Maliste/continue-watching') return `/${locale}/continue-watching/`;

  const trendPath = path.match(/^\/tendances(?:\/(.*))?$/);
  if (trendPath) {
    const tail = trendPath[1] || '';
    if (!tail || tail === 'list') return `/${locale}/trends/`;
    if (tail === 'dashboard') return `/${locale}/dashboard/trends/`;
    const watch = tail.match(/^([^/]+)\/watch(?:\/(\d+))?$/);
    if (watch) {
      return `/${locale}/trends/${watch[1]}/watch/${watch[2] ? `${watch[2]}/` : ''}`;
    }
    const detail = tail.match(/^([^/]+)(?:\/galerie)?$/);
    if (detail) return `/${locale}/trends/${detail[1]}/`;
  }

  const trailer = path.match(/^\/trailer\/(\d+)$/);
  if (trailer) return `/${locale}/trailers/?play=${trailer[1]}`;
  if (path === '/films/admin' || path === '/trailers/admin') {
    return `/${locale}/dashboard/admin/`;
  }
  return null;
}

export function proxy(request: NextRequest) {
  const pathname = request.nextUrl.pathname;
  if (pathname === '/api' || pathname.startsWith('/api/')) {
    const backendUrl =
      process.env.BACKEND_API_INTERNAL_URL || 'http://127.0.0.1:8000';
    const targetUrl = new URL(
      `${pathname}${request.nextUrl.search}`,
      backendUrl,
    );
    const requestHeaders = new Headers(request.headers);
    requestHeaders.set('x-forwarded-host', request.nextUrl.host);
    requestHeaders.set('x-forwarded-proto', request.nextUrl.protocol.slice(0, -1));
    return NextResponse.rewrite(targetUrl, { request: { headers: requestHeaders } });
  }

  const passwordResetPath = pathname.match(
    /^\/(?:(fr|en|sw|rn))?(\/accounts\/password\/reset(?:\/.*)?)$/,
  );
  if (passwordResetPath) {
    const locale = passwordResetPath[1] || preferredLocale(request);
    const backendUrl =
      process.env.BACKEND_API_INTERNAL_URL || 'http://127.0.0.1:8000';
    const targetUrl = new URL(
      `/${locale}${passwordResetPath[2]}${request.nextUrl.search}`,
      backendUrl,
    );
    const requestHeaders = new Headers(request.headers);
    requestHeaders.set('x-forwarded-host', request.nextUrl.host);
    requestHeaders.set('x-forwarded-proto', request.nextUrl.protocol.slice(0, -1));
    return NextResponse.rewrite(targetUrl, { request: { headers: requestHeaders } });
  }

  const localizedGoogleAuth = pathname.match(/^\/(fr|en|sw|rn)(\/accounts\/google\/.*)$/);
  const unlocalizedGoogleAuth = pathname.match(/^\/accounts\/google\/.*$/);
  if (localizedGoogleAuth || unlocalizedGoogleAuth) {
    const locale = localizedGoogleAuth?.[1] || preferredLocale(request);
    const googlePath = localizedGoogleAuth?.[2] || pathname;
    const backendUrl =
      process.env.BACKEND_API_INTERNAL_URL || 'http://127.0.0.1:8000';
    const targetUrl = new URL(
      `/${locale}${googlePath}${request.nextUrl.search}`,
      backendUrl,
    );
    const requestHeaders = new Headers(request.headers);
    requestHeaders.set('x-forwarded-host', request.nextUrl.host);
    requestHeaders.set('x-forwarded-proto', request.nextUrl.protocol.slice(0, -1));
    return NextResponse.rewrite(targetUrl, { request: { headers: requestHeaders } });
  }

  const accountUi = pathname.match(/^\/accounts\/(?!google\/).*/);
  if (accountUi) {
    const locale = preferredLocale(request);
    const target = accountUi[0].startsWith('/accounts/signup') ? '/register/' : '/login/';
    const localizedUrl = request.nextUrl.clone();
    localizedUrl.pathname = `/${locale}${target}`;
    return NextResponse.redirect(localizedUrl);
  }

  const unlocalizedAnalytics = pathname.match(/^\/admin\/analytics(?:\/(logs))?\/?$/);
  if (unlocalizedAnalytics) {
    const locale = preferredLocale(request);
    const analyticsPath = unlocalizedAnalytics[1] ? '/logs' : '';
    const localizedUrl = request.nextUrl.clone();
    localizedUrl.pathname = `/${locale}/dashboard/admin/analytics${analyticsPath}/`;
    return NextResponse.redirect(localizedUrl);
  }

  const legacyPath = legacyLocalizedPath(pathname);
  if (legacyPath) {
    const localizedUrl = request.nextUrl.clone();
    const [redirectPath, redirectQuery] = legacyPath.split('?');
    localizedUrl.pathname = redirectPath;
    if (redirectQuery) localizedUrl.search = `?${redirectQuery}`;
    return NextResponse.redirect(localizedUrl);
  }

  if (pathname === '/admin') {
    const localizedUrl = request.nextUrl.clone();
    localizedUrl.pathname = `/${preferredLocale(request)}/admin/`;
    return NextResponse.redirect(localizedUrl);
  }

  const firstSegment = pathname.split('/')[1];
  const locale = isSupportedLocale(firstSegment)
    ? firstSegment
    : preferredLocale(request);

  if (!isSupportedLocale(firstSegment)) {
    const localizedUrl = request.nextUrl.clone();
    localizedUrl.pathname = `/${locale}${pathname === '/' ? '' : pathname}`;
    const response = NextResponse.redirect(localizedUrl);
    response.cookies.set('NEXT_LOCALE', locale, {
      path: '/',
      maxAge: 60 * 60 * 24 * 365,
      sameSite: 'lax',
    });
    return response;
  }

  const rewrittenUrl = request.nextUrl.clone();
  rewrittenUrl.pathname = pathname.slice(`/${locale}`.length) || '/';
  const requestHeaders = new Headers(request.headers);
  requestHeaders.set('x-centlewood-locale', locale);
  const response = NextResponse.rewrite(rewrittenUrl, {
    request: { headers: requestHeaders },
  });
  response.cookies.set('NEXT_LOCALE', locale, {
    path: '/',
    maxAge: 60 * 60 * 24 * 365,
    sameSite: 'lax',
  });
  return response;
}

export const config = {
  matcher: [
    '/((?!media(?:/|$)|static(?:/|$)|_next(?:/|$)|manifest\\.webmanifest$|service-worker\\.js$|.*\\..*).*)',
  ],
};
